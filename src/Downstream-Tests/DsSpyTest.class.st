Class {
	#name : 'DsSpyTest',
	#superclass : 'TestCase',
	#instVars : [
		'spy',
		'hits'
	],
	#category : 'Downstream-Tests',
	#package : 'Downstream-Tests'
}

{ #category : 'running' }
DsSpyTest >> setUp [

	super setUp.
	hits := 0.
	spy := DsSpy
		       on: DsBadText >> #asString
		       do: [ hits := hits + 1 ]
]

{ #category : 'running' }
DsSpyTest >> tearDown [

	spy dsRemove.
	super tearDown
]

{ #category : 'tests' }
DsSpyTest >> testRemovePutsTheMethodBack [

	| method |
	method := DsBadText >> #asString.
	spy dsInstall.
	spy dsRemove.
	self assert: DsBadText >> #asString identicalTo: method.
	self assert: hits equals: 0
]

{ #category : 'tests' }
DsSpyTest >> testSpyRunsTheMethodAndTellsOnce [

	spy dsInstall.
	self assert: hits equals: 0.
	self should: [ DsBadText new asString ] raise: ZeroDivide.
	self should: [ DsBadText new asString ] raise: ZeroDivide.
	self assert: hits equals: 1
]
