Class {
	#name : 'DsChangeTest',
	#superclass : 'DsJournalingTest',
	#instVars : [
		'folder'
	],
	#category : 'Downstream-Tests',
	#package : 'Downstream-Tests'
}

{ #category : 'private' }
DsChangeTest >> load: methods [

	self write: methods.
	(DsRun request: Dictionary new journal: journal)
		start;
		change: (Dictionary new
				 at: 'folder' put: folder;
				 at: 'load' put: { self packageName };
				 at: 'unload' put: #(  );
				 yourself)
]

{ #category : 'private' }
DsChangeTest >> packageName [

	^ 'Downstream-Scratch'
]

{ #category : 'private' }
DsChangeTest >> scratch [

	^ self class environment at: #DsScratch ifAbsent: [ nil ]
]

{ #category : 'running' }
DsChangeTest >> setUp [

	super setUp.
	folder := FileSystem memory root / 'change'
]

{ #category : 'running' }
DsChangeTest >> tearDown [

	(DsChange folder: folder)
		unload: self packageName;
		apply.
	self packageOrganizer removePackage: self packageName.
	super tearDown
]

{ #category : 'tests' }
DsChangeTest >> testLoadsWhatDiffersOnly [

	| kept |
	self load: #( kept gone ).
	kept := self scratch >> #kept.
	self load: #( kept added ).
	self assertCollection: self scratch selectors hasSameElements: #( kept added ).
	self assert: self scratch >> #kept identicalTo: kept
]

{ #category : 'tests' }
DsChangeTest >> testObjectsStay [
	"The one thing that a new image never shows."

	| old |
	self load: #( kept ).
	old := self scratch new.
	self load: #( added ).
	self assert: (old perform: #added) equals: #added
]

{ #category : 'tests' }
DsChangeTest >> testWritesThatTheChangeIsThere [

	self load: #( kept ).
	self assert: self eventNames asArray equals: #( 'started' 'changed' ).
	self assertEmpty: (self events last at: 'undeclared')
]

{ #category : 'private' }
DsChangeTest >> write: methods [
	"Write the package with one class that has these methods."

	| package |
	package := (folder / self packageName) ensureCreateDirectory.
	(package / 'package.st')
		ensureDelete;
		writeStreamDo: [ :s | s << 'Package { #name : ''' << self packageName << ''' }' ].
	(package / 'DsScratch.class.st')
		ensureDelete;
		writeStreamDo: [ :s |
				s << 'Class { #name : ''DsScratch'', #superclass : ''Object'', #category : ''' << self packageName << ''', #package : '''
				<< self packageName << ''' }'.
				methods do: [ :each |
							s
								lf;
								lf;
								<< '{ #category : ''accessing'' }';
								lf;
								<< 'DsScratch >> ';
								<< each;
								<< ' [';
								lf;
								<< '	^ #';
								<< each;
								lf;
								<< ']' ] ]
]
