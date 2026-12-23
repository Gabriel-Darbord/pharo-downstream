Class {
	#name : 'DsProbeTest',
	#superclass : 'DsJournalingTest',
	#instVars : [
		'factory'
	],
	#category : 'Downstream-Tests',
	#package : 'Downstream-Tests'
}

{ #category : 'private' }
DsProbeTest >> apply: associations [

	(DsProbe journal: journal) apply: associations asDictionary
]

{ #category : 'running' }
DsProbeTest >> setUp [

	super setUp.
	factory := ClassFactoryForTestCase environment: self class environment
]

{ #category : 'running' }
DsProbeTest >> tearDown [

	factory cleanUp.
	super tearDown
]

{ #category : 'tests' }
DsProbeTest >> testAlias [

	self apply: {
			('kind' -> 'alias').
			('name' -> 'DsGoneClass').
			('target' -> 'DsSample') }.
	[ self assert: (self class environment at: #DsGoneClass) identicalTo: DsSample ] ensure: [
		self class environment removeKey: #DsGoneClass ]
]

{ #category : 'tests' }
DsProbeTest >> testClassVariable [

	| class |
	class := factory newClass.
	self apply: {
			('kind' -> 'classVariable').
			('class' -> class name).
			('name' -> 'Gone') }.
	self assert: (class classVarNames collect: [ :each | each asString ] as: Array) equals: #( 'Gone' )
]

{ #category : 'tests' }
DsProbeTest >> testMethodAndWithout [

	| class |
	class := factory newClass.
	self apply: {
			('kind' -> 'method').
			('class' -> class class name).
			('protocol' -> 'accessing').
			('source' -> 'gone ^ 3') }.
	self assert: (class perform: #gone) equals: 3.
	self apply: {
			('kind' -> 'without').
			('class' -> class class name).
			('selector' -> 'gone') }.
	self deny: (class class includesSelector: #gone)
]

{ #category : 'tests' }
DsProbeTest >> testWhatCannotBePutBackIsWritten [

	self apply: {
			('kind' -> 'classVariable').
			('class' -> 'NoSuchClass').
			('name' -> 'Gone') }.
	self assert: self eventNames asArray equals: #( 'probe-error' )
]
