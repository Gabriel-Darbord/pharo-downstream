Class {
	#name : 'DsFilePlacerTest',
	#superclass : 'TestCase',
	#category : 'Downstream-Tests',
	#package : 'Downstream-Tests'
}

{ #category : 'private' }
DsFilePlacerTest >> fileFrom: aSource under: aFolder to: aTarget [

	^ {
		  ('from' -> aSource).
		  ('under' -> aFolder).
		  ('to' -> aTarget) } asDictionary
]

{ #category : 'tests' }
DsFilePlacerTest >> testFileIsPlacedWhenItsFolderIsThere [

	| root source target |
	root := FileLocator temp / UUID new asString.
	root ensureCreateDirectory.
	[
		source := root / 'font'.
		source writeStreamDo: [ :s | s nextPutAll: 'abc' ].
		target := root / 'clone' / 'fonts' / 'font'.
		(DsFilePlacer
			 journal: (DsJournal on: (WriteStream on: String new))
			 files: { (self fileFrom: source pathString under: (root / 'clone') pathString to: target pathString) }) during: [
				self deny: target exists.
				(root / 'clone') ensureCreateDirectory.
				(Delay forMilliseconds: 600) wait ].
		self assert: target contents equals: 'abc' ] ensure: [ root ensureDeleteAll ]
]

{ #category : 'tests' }
DsFilePlacerTest >> testNoFilesNoProcess [

	self assert: ((DsFilePlacer journal: nil files: #(  )) during: [ 3 ]) equals: 3
]
